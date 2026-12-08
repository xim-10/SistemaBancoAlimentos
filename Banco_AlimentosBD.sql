CREATE DATABASE BancoAlimentos
GO

USE  BancoAlimentos
GO 

--TABLAS--

CREATE TABLE Donantes (
    IdDonante INT PRIMARY KEY IDENTITY(1,1),
    Nombre NVARCHAR(100) NOT NULL,
    Correo VARCHAR(150) NOT NULL,
    IdentificadorFiscal VARBINARY(8000) NULL
);
GO

CREATE TABLE Alimentos (
    IdAlimento INT PRIMARY KEY IDENTITY(1,1),
    Nombre NVARCHAR(100) NOT NULL,
    Unidad VARCHAR(15) NOT NULL
);
GO

CREATE TABLE Lotes (
    IdLote INT PRIMARY KEY IDENTITY(1,1),
    IdDonante INT NOT NULL,
    IdAlimento INT NOT NULL,
    Recepcion DATE NOT NULL,
    Caducidad DATE NOT NULL ,
    Existencia INT NOT NULL CHECK (Existencia >= 0),
    FOREIGN KEY (IdDonante) REFERENCES Donantes(IdDonante),
    FOREIGN KEY (IdAlimento) REFERENCES Alimentos(IdAlimento)
);
GO

CREATE TABLE Organizaciones (
    IdOrganizacion INT PRIMARY KEY IDENTITY(1,1),
    Nombre NVARCHAR(120) NOT NULL,
    Zona NVARCHAR(80) NOT NULL,
    Documento VARBINARY(8000) NULL
);
GO

CREATE TABLE Solicitudes (
    IdSolicitud INT PRIMARY KEY IDENTITY(1,1),
    Folio BIGINT UNIQUE NOT NULL,
    IdOrganizacion INT NOT NULL,
    Fecha DATE NOT NULL DEFAULT GETDATE(),
    Estado VARCHAR(20) NOT NULL CHECK (Estado IN ('Pendiente', 'Surtida', 'Cancelada')),
    FOREIGN KEY (IdOrganizacion) REFERENCES Organizaciones(IdOrganizacion)
);
GO

CREATE TABLE DetalleSolicitudes (
    IdDetalle INT PRIMARY KEY IDENTITY(1,1),
    IdSolicitud INT NOT NULL,
    IdAlimento INT NOT NULL,
    Cantidad INT NOT NULL CHECK (Cantidad > 0),
    FOREIGN KEY (IdSolicitud) REFERENCES Solicitudes(IdSolicitud),
    FOREIGN KEY (IdAlimento) REFERENCES Alimentos(IdAlimento)
);
GO

CREATE TABLE SalidasLote (
    IdSalida INT PRIMARY KEY IDENTITY(1,1),
    IdDetalle INT NOT NULL,
    IdLote INT NOT NULL,
    Cantidad INT NOT NULL CHECK (Cantidad > 0),
    Fecha DATE DEFAULT GETDATE(),
    FOREIGN KEY (IdDetalle) REFERENCES DetalleSolicitudes(IdDetalle),
    FOREIGN KEY (IdLote) REFERENCES Lotes(IdLote)
);
GO

----------------------TABLAS AUDITORIA--------------------------------

----tablas de Lotes-----

CREATE TABLE Auditoria_log_Lotes (
   AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdLote INT,
    Operacion VARCHAR(20),
    Usuario VARCHAR(100),
    ExistenciaAnterior INT,
    ExistenciaNueva INT,
    FechaMovimiento DATETIME DEFAULT GETDATE()
);


CREATE TABLE Auditoria_elim_Lotes (
   AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdLote INT,
    Operacion VARCHAR(20),
    Usuario VARCHAR(100),
    ExistenciaAnterior INT,
    ExistenciaNueva INT,
    FechaMovimiento DATETIME DEFAULT GETDATE()
);

CREATE TABLE Auditoria_Act_Lotes(
	AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdActLote INT,
    Operacion VARCHAR(20),
    Usuario VARCHAR(100),
    Cantidad INT,
    FechaMovimiento DATETIME DEFAULT GETDATE()
);

CREATE TABLE Auditoria_SalidasLotes (
    AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdSalida INT,
    Operacion VARCHAR(20),
    Usuario VARCHAR(100),
    Cantidad INT,
    FechaMovimiento DATETIME DEFAULT GETDATE()
);

------------SOLICITUDES----------
CREATE TABLE Auditoria_Solicitudes (
    AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdSolicitud INT,
    Operacion VARCHAR(20),
    Usuario VARCHAR(50),
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    FechaMovimiento DATETIME DEFAULT GETDATE()
);


-----DONANTES-----

CREATE TABLE Auditoria_Donante(
    AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdDonante INT ,
    Operacion VARCHAR(20),
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    FechaMovimiento DATETIME DEFAULT GETDATE()
);


----Alimentos----
CREATE TABLE Auditoria_Alimentos(
    AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdAlimento INT ,
    Operacion VARCHAR(20),
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    FechaMovimiento DATETIME DEFAULT GETDATE()
);


-----Organizaciones---
CREATE TABLE Auditoria_Organizaciones(
    AuditoriaID INT IDENTITY(1,1) PRIMARY KEY,
    IdOrganizacion INT ,
    Operacion VARCHAR(20),
    EstadoAnterior VARCHAR(20),
    EstadoNuevo VARCHAR(20),
    FechaMovimiento DATETIME DEFAULT GETDATE()
);
GO

---------------------------insertar datos---------------------------

INSERT INTO Lotes (IdDonante, IdAlimento, Recepcion, Caducidad, Existencia) VALUES
(2,  2,  '2026-02-01', '2027-02-01', 120),
(3,  3,  '2026-02-05', '2026-12-10', 85),
(4,  4,  '2026-02-10', '2027-06-15', 200),
(5,  5,  '2026-02-12', '2026-11-30', 300),
(6,  6,  '2026-02-15', '2027-01-20', 90),
(7,  7,  '2026-02-18', '2027-08-01', 150),
(8,  8,  '2026-02-20', '2026-12-05', 60),
(9,  9,  '2026-03-01', '2027-03-01', 140),
(10, 10, '2026-03-04', '2026-12-15', 75),
(11, 11, '2026-03-07', '2026-11-28', 110),
(12, 12, '2026-03-10', '2026-12-01', 95),
(13, 13, '2026-03-12', '2026-12-20', 130),
(14, 14, '2026-03-15', '2026-12-18', 180),
(15, 15, '2026-03-18', '2026-11-25', 50);
GO
------.------------solicitudes---------------

INSERT INTO Solicitudes (Folio, IdOrganizacion, Fecha, Estado) VALUES
(NEXT VALUE FOR seq_FolioSolicitud, 2,  '2026-03-02', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 3,  '2026-03-03', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 4,  '2026-03-04', 'Cancelada'),
(NEXT VALUE FOR seq_FolioSolicitud, 5,  '2026-03-05', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 6,  '2026-03-06', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 7,  '2026-03-07', 'Cancelada'),
(NEXT VALUE FOR seq_FolioSolicitud, 8,  '2026-03-08', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 9,  '2026-03-09', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 10, '2026-03-10', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 11, '2026-03-11', 'Cancelada'),
(NEXT VALUE FOR seq_FolioSolicitud, 12, '2026-03-12', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 13, '2026-03-13', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 14, '2026-03-14', 'Pendiente'),
(NEXT VALUE FOR seq_FolioSolicitud, 15, '2026-03-15', 'Pendiente');
GO

--------------------detalle solicituds-------------------------------
INSERT INTO DetalleSolicitudes (IdSolicitud, IdAlimento, Cantidad) VALUES
(1,  1,  10),
(2,  2,  20),
(3,  3,  15),
(4,  4,  30),
(5,  5,  25),
(6,  6,  15),
(7,  7,  20),
(8,  8,  10),
(9,  9,  25),
(10, 10, 15),
(11, 11, 20),
(12, 12, 15),
(13, 13, 25),
(14, 14, 30),
(15, 15, 10);
GO

-------------------------salidas-------------------------------
INSERT INTO SalidasLote (IdDetalle, IdLote, Cantidad) VALUES
(1,  1,  10),
(2,  2,  10),
(3,  3,  10),
(4,  4,  15),
(5,  5,  10),
(6,  6,  10),
(7,  7,  10),
(8,  8,  5),
(9,  9,  15),
(10, 10, 10),
(11, 11, 10),
(12, 12, 10),
(13, 13, 15),
(14, 14, 20),
(15, 15, 5);
GO



------------------------TRIGGERS------------------------------

-------------------------------LOTES-------------------------

--trigger de insertar-----
CREATE TRIGGER trg_ins_Lotes
ON Lotes
AFTER INSERT
AS
BEGIN
    INSERT INTO Auditoria_log_Lotes (IdLote, Operacion,Usuario, ExistenciaAnterior, ExistenciaNueva)
    SELECT
        IdLote,
        'INSERCION',
        null,
        nULL,
        Existencia
    FROM inserted
END;
GO

INSERT INTO Lotes (IdDonante, IdAlimento, Recepcion, Caducidad, Existencia)
VALUES (15, 16, '2026-04-01', '2027-04-01', 45);
GO

select * from Auditoria_log_Lotes

----trigger de elimininar----
CREATE TRIGGER trg_elim_Lotes
ON Lotes
AFTER DELETE
AS
BEGIN
    INSERT INTO Auditoria_elim_Lotes (IdLote, Operacion, Usuario, ExistenciaAnterior, ExistenciaNueva)
    SELECT
        IdLote,
        'ELIMINACION',
        null,
        Existencia,
        null
    FROM deleted
END;
GO


DELETE FROM Lotes
WHERE Recepcion = '2026-04-01'
GO


select * from Auditoria_elim_Lotes
----trigger actualizar-----

CREATE TRIGGER trg_act_Lotes
ON Lotes
AFTER UPDATE
AS
BEGIN
    INSERT INTO Auditoria_log_Lotes (IdLote, Operacion, Usuario, ExistenciaAnterior, ExistenciaNueva)
    SELECT
        i.IdLote,
        'ACTUALIZACION',
        null,
        d.Existencia,
        i.Existencia
    FROM inserted i
    INNER JOIN deleted d ON i.IdLote = d.IdLote;

    INSERT INTO Auditoria_Act_Lotes (IdActLote, Operacion, Usuario, Cantidad)
    SELECT
        IdLote,
        'ACTUALIZACION',
        null,
        Existencia
    FROM inserted
END;
GO
UPDATE Solicitudes
SET Estado = 'Surtida'
WHERE IdSolicitud = 2;
GO
select* from Solicitudes

---------------------SOLICITUDES--------------------------

--TRIGGER INSERTAR

CREATE TRIGGER trg_ins_Solicitudes
ON Solicitudes
AFTER INSERT
AS
BEGIN
    INSERT INTO Auditoria_Solicitudes (IdSolicitud, Operacion, Usuario, EstadoAnterior, EstadoNuevo)
    SELECT
        IdSolicitud,
        'INSERCION',
        NULL,
        NULL,
        Estado
    FROM inserted
END;
GO

select * from Auditoria_Solicitudes

---trigger eliminar

CREATE TRIGGER trg_elim_Solicitudes
ON Solicitudes
AFTER DELETE
AS
BEGIN
    INSERT INTO Auditoria_Solicitudes (IdSolicitud, Operacion, Usuario, EstadoAnterior, EstadoNuevo)
    SELECT
        IdSolicitud,
        'ELIMINACION',
        NULL,
        Estado,
        NULL
    FROM deleted
END;
GO
select *from Auditoria_Solicitudes


-----trigger actualizar

CREATE TRIGGER trg_act_Solicitudes
ON Solicitudes
AFTER UPDATE
AS
BEGIN
    INSERT INTO Auditoria_Solicitudes (IdSolicitud, Operacion, Usuario, EstadoAnterior, EstadoNuevo)
    SELECT
        i.IdSolicitud,
        'ACTUALIZACION',
        NULL,
        d.Estado,
        i.Estado
    FROM inserted i
    INNER JOIN deleted d ON i.IdSolicitud = d.IdSolicitud;
END;
GO

UPDATE Solicitudes
SET Estado = 'Surtida'
WHERE Folio = 9990;
GO

select* from  Auditoria_Solicitudes
------------------------------organizaciones------------------------------------
------trigger  insertar
CREATE TRIGGER trg_ins_Organizaciones
ON Organizaciones
AFTER INSERT
AS
BEGIN
    INSERT INTO Auditoria_Organizaciones (IdOrganizacion, Operacion, EstadoAnterior, EstadoNuevo)
    SELECT
        IdOrganizacion,
        'INSERCION',
        NULL,
        NULL
    FROM inserted
END;
GO

INSERT INTO Organizaciones (Nombre, Zona, Documento)
VALUES ('Comedor Temporal Prueba', 'Norte', NULL);
GO
select*from Auditoria_Organizaciones
--------trigger  eliminar 
CREATE TRIGGER trg_elim_Organizaciones
ON Organizaciones
AFTER DELETE
AS
BEGIN
    INSERT INTO Auditoria_Organizaciones (IdOrganizacion, Operacion, EstadoAnterior, EstadoNuevo)
    SELECT
        IdOrganizacion,
        'ELIMINACION',
        NULL,
        NULL
    FROM deleted
END;
GO
DELETE FROM Organizaciones
WHERE Nombre = 'Comedor Temporal Prueba'


select*from Auditoria_Organizaciones


--------trigger actualizar
CREATE TRIGGER trg_act_Organizaciones
ON Organizaciones
AFTER UPDATE
AS
BEGIN
    INSERT INTO Auditoria_Organizaciones (IdOrganizacion, Operacion, EstadoAnterior, EstadoNuevo)
    SELECT
        i.IdOrganizacion,
        'ACTUALIZACION',
        NULL,
        NULL
    FROM inserted i
    INNER JOIN deleted d ON i.IdOrganizacion = d.IdOrganizacion
END;
GO

SELECT * FROM Auditoria_Organizaciones

-----------------------------------transacciones------------------------------------------
CREATE PROCEDURE Registra_Salida
    @IdDetalle INT,
    @IdLote INT,
    @Cantidad INT
AS
BEGIN
    BEGIN TRANSACTION
    IF (SELECT Existencia
        FROM Lotes
        WHERE IdLote = @IdLote) >= @Cantidad
    BEGIN
        INSERT INTO SalidasLote (IdDetalle, IdLote, Cantidad)
        VALUES (@IdDetalle, @IdLote, @Cantidad)

        UPDATE Lotes
        SET Existencia = Existencia - @Cantidad
        WHERE IdLote = @IdLote

        COMMIT TRANSACTION
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION
    END
END
GO

EXEC Registra_Salida @IdDetalle = 1, @IdLote = 1, @Cantidad = 10
------------------------------PROCEDIMIENTOS--------------------------
CREATE PROCEDURE Recibir_Lote
    @IdDonante INT,
    @IdAlimento INT,
    @Recepcion DATE,
    @Caducidad DATE,
    @Existencia INT
AS
BEGIN
    BEGIN TRANSACTION
    IF @Existencia >= 0
    BEGIN
        INSERT INTO Lotes (IdDonante, IdAlimento, Recepcion, Caducidad, Existencia)
        VALUES (@IdDonante, @IdAlimento, @Recepcion, @Caducidad, @Existencia)
        COMMIT TRANSACTION
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION
    END
END
GO

EXEC Recibir_Lote @IdDonante = 1, @IdAlimento = 1,@Recepcion = '2026-04-05',@Caducidad = '2027-04-05',@Existencia = 50

-----------------------------------
CREATE PROCEDURE Registrar_Solicitud
    @Folio BIGINT,
    @IdOrganizacion INT,
    @IdAlimento INT,
    @Cantidad INT
AS
BEGIN
    BEGIN TRANSACTION
    IF @Cantidad >0
    BEGIN
        INSERT INTO Solicitudes (Folio, IdOrganizacion, Estado)
        VALUES (@Folio, @IdOrganizacion, 'Pendiente')
        INSERT INTO DetalleSolicitudes (IdSolicitud, IdAlimento, Cantidad)
        SELECT IdSolicitud, @IdAlimento, @Cantidad
        FROM Solicitudes
        WHERE Folio = @Folio
      COMMIT TRANSACTION
    END
    ELSE
    BEGIN
        ROLLBACK TRANSACTION
    END
END
GO
EXEC Registrar_Solicitud @Folio = 9992,@IdOrganizacion = 1, @IdAlimento = 1,@Cantidad = 15

------------------------------------
CREATE PROCEDURE Surtir_Caducidad
    @IdDetalle INT,
    @IdAlimento INT,
    @Cantidad INT
AS
BEGIN
    BEGIN TRANSACTION
    IF (
        SELECT Existencia
        FROM Lotes
        WHERE IdAlimento = @IdAlimento
          AND Existencia > 0
          AND Caducidad = (
              SELECT MIN(Caducidad)
              FROM Lotes
              WHERE IdAlimento = @IdAlimento AND Existencia >0 ) ) >= @Cantidad
    BEGIN
        INSERT INTO SalidasLote (IdDetalle, IdLote, Cantidad)
        SELECT @IdDetalle, IdLote, @Cantidad
        FROM Lotes
        WHERE IdAlimento = @IdAlimento
          AND Existencia > 0
          AND Caducidad = (
              SELECT MIN(Caducidad)
              FROM Lotes
              WHERE IdAlimento = @IdAlimento AND Existencia > 0)
        UPDATE Lotes
        SET Existencia = Existencia - @Cantidad
        WHERE IdAlimento = @IdAlimento
          AND Existencia > 0
          AND Caducidad = (
              SELECT MIN(Caducidad)
              FROM Lotes
              WHERE IdAlimento = @IdAlimento AND Existencia > 0)

        COMMIT TRANSACTION
        END
        ELSE
        BEGIN
        ROLLBACK TRANSACTION
    END
END
GO
EXEC Surtir_Caducidad @IdDetalle = 1,@IdAlimento = 1 ,@Cantidad = 10

--------------------------secuencia y pivot --------------------------------------
CREATE SEQUENCE seq_FolioSolicitud
    AS INT
    START WITH 1000
    INCREMENT BY 10
    MINVALUE 1000
    MAXVALUE 9999
    CYCLE
GO

INSERT INTO Solicitudes (Folio, IdOrganizacion, Estado)
VALUES (NEXT VALUE FOR seq_FolioSolicitud, 1, 'Pendiente');
GO

SELECT * FROM Solicitudes

CREATE TABLE Lotes_Semestre1 (
    IdLote INT PRIMARY KEY,
    IdDonante INT NOT NULL,
    IdAlimento INT NOT NULL,
    Recepcion DATE NOT NULL,
    Caducidad DATE NOT NULL,
    Existencia INT NOT NULL CHECK (Existencia >= 0)
);
GO

CREATE TABLE Lotes_Semestre2 (
    IdLote INT PRIMARY KEY,
    IdDonante INT NOT NULL,
    IdAlimento INT NOT NULL,
    Recepcion DATE NOT NULL,
    Caducidad DATE NOT NULL,
    Existencia INT NOT NULL CHECK (Existencia >= 0)
);
GO

INSERT INTO Lotes_Semestre1 (IdLote, IdDonante, IdAlimento, Recepcion, Caducidad, Existencia)
SELECT IdLote, IdDonante, IdAlimento, Recepcion, Caducidad, Existencia
FROM Lotes
WHERE MONTH(Recepcion) BETWEEN 1 AND 6;
GO

INSERT INTO Lotes_Semestre2 (IdLote, IdDonante, IdAlimento, Recepcion, Caducidad, Existencia)
SELECT IdLote, IdDonante, IdAlimento, Recepcion, Caducidad, Existencia
FROM Lotes
WHERE MONTH(Recepcion) BETWEEN 7 AND 12;
GO
---------------------------pivot---------------------------------
CREATE TABLE PivotZona_Mes (
    Zona VARCHAR(50),
    Enero INT,
    Febrero INT,
    Marzo INT
);
GO

INSERT INTO PivotZona_Mes
SELECT * FROM (
    SELECT
        o.Zona,
        DATENAME(MONTH, s.Fecha) AS Mes,
        s.IdSolicitud
    FROM Solicitudes s
    INNER JOIN Organizaciones o ON s.IdOrganizacion = o.IdOrganizacion
    WHERE s.Estado = 'Surtida'
) AS Fuente
PIVOT (
    COUNT(IdSolicitud)
    FOR Mes IN ([Enero], [Febrero], [Marzo])
) AS PivotSolicitudes
GO

SELECT * FROM PivotZona_Mes
GO


-----------------TECNICAS AVANZADAS-------------------
----Clasificar lotes
SELECT
    IdLote,
    IdAlimento,
    Recepcion,
    Caducidad,
    Existencia,
    CASE
        WHEN Caducidad < GETDATE() THEN 'Caducado'
        WHEN Caducidad <= DATEADD(DAY, 15, GETDATE()) THEN 'Por vencer'
        ELSE 'Vigente'
    END AS EstadoVigencia
FROM Lotes
GO


----unir las salidas lotes y donantes
SELECT
    SalidasLote.IdSalida,
    SalidasLote.Cantidad,
    SalidasLote.Fecha,
    Lotes.IdLote,
    Lotes.IdAlimento,
    Lotes.Recepcion,
    Lotes.Caducidad,
    Lotes.Existencia,
    Donantes.IdDonante,
    Donantes.Nombre
FROM SalidasLote
INNER JOIN Lotes ON SalidasLote.IdLote = Lotes.IdLote
INNER JOIN Donantes ON Lotes.IdDonante = Donantes.IdDonante;
GO

------ordenar las organizaciones
SELECT
    o.IdOrganizacion,
    o.Nombre AS Organizacion,
    o.Zona,
    COUNT(s.IdSolicitud) AS SolicitudesSurtidas,
    DENSE_RANK() OVER (ORDER BY COUNT(s.IdSolicitud) DESC) AS Lugardeorganizacion
FROM Organizaciones o
INNER JOIN Solicitudes s ON o.IdOrganizacion = s.IdOrganizacion
WHERE s.Estado = 'Surtida'
GROUP BY o.IdOrganizacion, o.Nombre, o.Zona
GO

---------------------------------indices---------------------------------
CREATE INDEX Donantes_Correo
ON Donantes (Correo)
GO
SET STATISTICS IO ON
SET STATISTICS TIME ON
GO

SELECT IdDonante, Nombre, Correo
FROM Donantes
WHERE Correo = 'donante@ejemplo'
GO



CREATE INDEX Alimento_Caducidad
ON Lotes (IdAlimento, Caducidad)
INCLUDE (Existencia)
GO

SET STATISTICS IO ON
SET STATISTICS TIME ON
GO

SELECT IdLote, Caducidad, Existencia
FROM Lotes
WHERE IdAlimento = 1
  AND Existencia > 0
  AND Caducidad = (
      SELECT MIN(Caducidad)
      FROM Lotes
      WHERE IdAlimento = 1 AND Existencia > 0
  );
GO

------------------errores-----------------
CREATE TABLE BitacoraErrores (
    IdError INT IDENTITY(1,1) PRIMARY KEY,
    Fecha DATETIME DEFAULT GETDATE(),
    NumeroError INT,
    LineaError INT
)
GO

CREATE PROCEDURE RegistrarSalida
    @IdLote INT,
    @Cantidad INT
AS
BEGIN
    BEGIN TRY
        BEGIN TRANSACTION
        INSERT INTO SalidasLote (IdLote, Cantidad)
        VALUES (@IdLote, @Cantidad)
        UPDATE Lotes
        SET Existencia = Existencia - @Cantidad
        WHERE IdLote = @IdLote

        COMMIT TRANSACTION
    END TRY
    BEGIN CATCH
        IF @@TRANCOUNT > 0
            ROLLBACK TRANSACTION

        INSERT INTO BitacoraErrores (NumeroError, LineaError)
        VALUES (ERROR_NUMBER(), ERROR_LINE())
    END CATCH
END
GO

EXEC RegistrarSalida @IdLote = 1, @Cantidad = 999999
GO

SELECT * FROM BitacoraErrores


-------------------------------------seguridad y cifrado--------------------------------------
CREATE MASTER KEY ENCRYPTION BY PASSWORD = 'BancoAlimentosSeguro123$';
GO

CREATE CERTIFICATE CertificadoBanco
WITH SUBJECT = 'Certificado para cifrar datos sensibles';
GO

CREATE SYMMETRIC KEY ClaveBanco
WITH ALGORITHM = AES_256
ENCRYPTION BY CERTIFICATE CertificadoBanco;
GO

OPEN SYMMETRIC KEY ClaveBanco
DECRYPTION BY CERTIFICATE CertificadoBanco;

INSERT INTO Donantes (Nombre, Correo, IdentificadorFiscal) VALUES
('Supermercados del Centro', 'contacto@supercentro.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'RFC900115ABC')),
('Agroindustrias del Norte', 'ventas@agronorte.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'RFC850322XYZ')),
('Comercializadora del Valle', 'contacto@comercialvalle.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'CVM920410H12')),
('Empacadora La Sierra', 'ventas@empacadoralasierra.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'ELS881105M45')),
('Distribuidora Grano de Oro', 'logistica@granodeoro.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DGO950719P89')),
('Lácteos Santa Clara del Sur', 'donaciones@lacteossur.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'LSS910228K31')),
('Frutas y Verduras El Mercado', 'admin@elmercadofv.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'FVM970914R67')),
('Molinos San José', 'contacto@molinossanjose.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'MSJ860503T19')),
('Panificadora Trigo Dorado', 'info@trigodorado.com.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'PTD930117N28')),
('Aceites y Grasas del Bajío', 'logistica@aceitesbajio.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'AGB890609Q62')),
('Cárnicos y Embutidos Norte', 'operaciones@carnicosnorte.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'CEN941030J41')),
('Hortalizas Frescas del Sol', 'contacto@hortalizasol.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'HFS960318L85')),
('Bebidas y Jugos Naturales', 'donaciones@jugosnaturales.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'BJN920725C14')),
('Abarrotes Mayorista Central', 'ventas@abarrotescentral.mx', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'AMC871102E90')),
('Semillas y Legumbres México', 'admin@semillasmexico.com', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'SLM950412G37'));

INSERT INTO Alimentos (Nombre, Unidad) VALUES
('Arroz', 'Kilos'),
('Frijol', 'Kilos'),
('Leche', 'Litros'),
('Lenteja', 'Kilos'),
('Atún en Agua', 'Latas'),
('Avena en Hojuelas', 'Kilos'),
('Azúcar Estándar', 'Kilos'),
('Sal de Mesa', 'Kilos'),
('Pasta para Sopa', 'Paquetes'),
('Huevo Fresco', 'Cajas'),
('Jitomate Saladette', 'Kilos'),
('Cebolla Blanca', 'Kilos'),
('Papa Blanca', 'Kilos'),
('Jugo de Manzana', 'Litros'),
('Pan de Caja', 'Paquetes'),
('Garbanzo', 'Kilos'),
('Papa cambray', 'Kilos');

INSERT INTO Organizaciones (Nombre, Zona, Documento) VALUES
('Comedor Esperanza', 'Norte', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-001')),
('Centro Día Adulto Mayor', 'Poniente', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-005')),
('Albergue Caminantes de Paz', 'Norte', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-006')),
('Fundación Manos que Ayudan', 'Sur', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-007')),
('Comedor Santa María', 'Centro', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-008')),
('Hogar Dulce Refugio', 'Oriente', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-009')),
('Asociación Vida Plena', 'Poniente', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-010')),
('Casa del Migrante Esperanza', 'Norte', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-011')),
('Patronato Pro-Niñez Sur', 'Sur', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-012')),
('Comedor San Judas Tadeo', 'Centro', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-013')),
('Albergue La Aurora', 'Oriente', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-014')),
('Estancia del Abuelo Feliz', 'Poniente', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-015')),
('Centro Comunitario Frontera', 'Norte', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-016')),
('Fundación Sembrando Futuro', 'Sur', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-017')),
('Casa Hogar Alegria', 'Sur', ENCRYPTBYKEY(KEY_GUID('ClaveBanco'), 'DOC-002'));

CLOSE SYMMETRIC KEY ClaveBanco;
GO

SELECT 'Tablas' AS Tipo, COUNT(*) AS Total FROM sys.tables
UNION ALL
SELECT 'Procedimientos', COUNT(*) FROM sys.procedures
UNION ALL
SELECT 'Triggers', COUNT(*) FROM sys.triggers
UNION ALL
SELECT 'Donantes', COUNT(*) FROM Donantes
UNION ALL
SELECT 'Alimentos', COUNT(*) FROM Alimentos
UNION ALL
SELECT 'Organizaciones', COUNT(*) FROM Organizaciones
UNION ALL
SELECT 'Lotes', COUNT(*) FROM Lotes
UNION ALL
SELECT 'Solicitudes', COUNT(*) FROM Solicitudes;
