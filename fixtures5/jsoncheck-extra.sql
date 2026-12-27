USE `synthetic`;
CREATE TABLE `t` (`doc` longtext COLLATE utf8mb4_bin CHECK (json_valid(`doc`)) CHECK (length(`doc`) > 2)) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
INSERT INTO `t` VALUES ('{}');
